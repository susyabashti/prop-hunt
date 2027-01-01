"""Old Crow: a rider of about sixty-five, lean in the face and heavy in the body. The face is our own: a long skull, a hooked nose, pale eyes."""
import numpy as np

from face import LR, moves
from girth import sized
from hunters.blackbeard.body import falling
from skinpaint import step

BODY = dict(tall=1.86, gender=1.0, age=0.88, muscle=0.84, weight=0.74, ideal=0.68, height=0.66, race={"caucasian": 1.0})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 43.5, "shoulders": 55.5, "chest": 117, "waist": 104, "hips": 107, "upper arm": 38.5, "forearm": 32.5, "wrist": 19.2, "palm": 9.6, "hand": 20,
        "thigh": 62, "knee": 41.5, "calf": 41.5, "ankle": 25.5}
SHAPE = {
    "head/head-oval": 0.45, "head/head-rectangular": 0.10, "head/head-fat": -0.45, "head/head-scale-horiz": -0.15,
    "forehead/forehead-trans": -0.15, "forehead/forehead-temple": -0.50,
    "eyebrows/eyebrows-trans-forward": 0.50, "eyebrows/eyebrows-trans-down": 0.20, "eyebrows/eyebrows-angle-down": 0.35,
    "eyes/*-eye-eyefold-angle-down": 0.25, "eyes/*-eye-bag": 0.50, "eyes/*-eye-push1-in": 0.30, "eyes/*-eye-height1": 0.10, "eyes/*-eye-height2": 0.20, "eyes/*-eye-height3": 0.10,
    "nose/nose-hump": 0.85, "nose/nose-curve-convex": 0.45, "nose/nose-scale-vert": 0.05, "nose/nose-scale-depth": -0.45, "nose/nose-scale-horiz": 0.05, "nose/nose-point-down": 0.35,
    "cheek/*-cheek-bones": 0.80, "cheek/*-cheek-inner": -0.60, "cheek/*-cheek-volume": -0.60,
    "chin/chin-width": -0.15, "chin/chin-bones": 0.20, "chin/chin-prominent": 0.25,
    "mouth/mouth-laugh-lines-in": 0.60, "mouth/mouth-scale-horiz": -0.05, "mouth/mouth-upperlip-volume": -0.30, "mouth/mouth-lowerlip-volume": -0.15,
    "ears/*-ear-scale": 0.25,
    # nobody is symmetrical
    "asym/asym-nose-1-l": 0.35, "asym/asym-brown-1-r": 0.25, "asym/asym-jaw-1-r": 0.20,
}


# He looks hard at everything, even when he is calm: the brow low, the eye wide open under it.
GLARE = {**LR(browDown=0.80, eyeWide=0.70, noseSneer=0.30, mouthFrown=0.35), "jawForward": 0.12}
# how much of that is gone when he makes another face (build.py)
LESS = dict(blink=LR(eyeWide=0.70), happy=LR(browDown=0.45, noseSneer=0.25, mouthFrown=0.35), laugh=LR(browDown=0.50, noseSneer=0.25, mouthFrown=0.35, eyeWide=0.40),
            surprised=LR(browDown=0.80, noseSneer=0.30, eyeWide=0.35), angry=LR(browDown=0.50, noseSneer=0.15), suspicious=LR(browDown=0.45, eyeWide=0.30))


def person():
    H = sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)
    H.x = H.x + moves(H, GLARE)
    return H


SKIN = dict(arms=(0.72, 1.02), base="#b58466", like="#c79a7c", age=1.25, red=0.72, sun=1.0, freckles=0.35, stubble=0.35, stubble_color="#8d8479", lips="#96604f", scar=False, frown=1.0, grime=0.20, folds="#70402f",
            white="#7c6858", scalp="#6a5647",
            beard_hair=(("#b5ac9e", 26000, 0.75), ("#5f5347", 17000, 0.65), ("#ddd7cb", 9000, 0.60)),
            scalp_hair=(("#4a3b2e", 26000, 0.80), ("#85705a", 12000, 0.60), ("#b3a795", 5000, 0.60)))
EYES = dict(dark="#18252b", mid="#4a6670", light="#8ba6ab", amber=0.06, white="#b3a596")
EYE_WET = 0.40
# the long hair is still brown, the beard is grey
HAIR = dict(dark="#7d7467", light="#d6cfc3", grey="#e6e1d6", greys=0.14, roots=0.30, waves=0.110, paler=((3, 4, 5, 6), "#35261b", "#80603f"))
HAIR_ROUGH = 0.52
END = 0.138  # how far below the eyes the long hair reaches
LINE = ((0, 0.078), (24, 0.076), (40, 0.066), (52, 0.046), (64, 0.010), (74, -0.022), (86, -0.026), (92, 0.012), (112, 0.008), (117, -0.026), (128, -0.066), (180, -0.088))
SKIN["hairline"] = LINE
BROW = dict(arch=((0.208, 0.020), (0.192, 0.050), (0.187, 0.084), (0.200, 0.114), (0.217, 0.134)), thick=(0.0120, 0.0130, 0.0115, 0.0090, 0.0055))
SKIN["brow"] = ("#6e6254", 0.45, BROW["arch"], BROW["thick"])


class Solid:
    """What hair falls on: the body, and the coat with its collar once they are made."""

    def __init__(self, H):
        import cloth
        import where
        from scipy.spatial import cKDTree
        x, F, _ = cloth.surface(H, 1)
        self.part = [(cKDTree(x), x, cloth.normals(x, F))]
        for k in ("coat", "collar"):
            d = where.load("oldcrow", k)
            if d is not None:
                self.part.append((cKDTree(d["x"]), d["x"], cloth.normals(d["x"], d["F"])))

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
            on = d[:, 0] < 0.05
            p = p + m * (np.maximum(gap - h, 0) * on)[:, None]
            better = on & (h < near)
            near[better], out[better] = h[better], m[better]
        return p, out


def long_hair(S, solid, eyes, hat=None, n=192, seg=10, width=0.0245, seed=3, brim=0.050):
    """Grey-brown hair in loose waves from under the hat, over the ears and down to the collar."""
    import hair as h
    import skinpaint
    sheet = skinpaint.Sheet(S.P, S.N, S.mask)
    z = S.P[..., 2] - eyes[2]
    dens = np.maximum(skinpaint.hair_area(sheet, eyes, LINE), 0) * step(brim + 0.014, brim + 0.004, z) * (0.15 + 0.85 * step(-0.070, -0.035, z))
    u, v = h.scatter(S, dens, n, seed)
    rng = np.random.default_rng(seed)
    p, nr, *_ = S.at(u, v)
    a = np.arctan2(p[:, 0], eyes[1] + 0.09 - p[:, 1])
    s = np.sign(a)
    front = step(1.70, 1.25, np.abs(a) + rng.normal(0, 0.10, n))
    way = np.stack([0.05 * s, np.full(n, 0.26), np.full(n, -0.90)], 1) + nr * 0.20 + rng.normal(0, 0.09, (n, 3))  # combed back behind the ears
    lay = 0.003 + 0.022 * rng.random(n) ** 1.1
    lean = np.stack([0.03 * s, 0.6 + 0 * s, np.full(n, -0.4)], 1)
    end = eyes[2] - END + rng.uniform(-0.022, 0.055, n) + 0.030 * front
    C, O, L = falling(solid, p + nr * 0.0005, way, rng.uniform(0.13, 0.26, n), lay, lean, rng.uniform(0.28, 0.55, n), seed, seg, end=end, pull=0.42, slow=0.10)
    ok = (L > 0.035) & (np.abs(C[:, :, 0]).max(1) < 0.108) & (C[:, :, 1].min(1) > eyes[1] + 0.045)  # none in front of the ears, over the cheeks
    C, O, L = C[ok], O[ok], L[ok]
    # a lock that meets the collar ends there, before it would pile up on it
    d = np.diff(C, axis=1)
    flat = d[:, :, 2] > -0.62 * np.maximum(np.linalg.norm(d, axis=2), 1e-9)
    flat |= C[:, 1:, 1] > S.P[S.mask & (S.P[..., 2] > eyes[2])][:, 1].max() + 0.012  # nor does one stand off behind his neck
    flat[:, :2] = False
    last = np.where(flat.any(1), flat.argmax(1), seg)
    at = np.linspace(0, 1, seg + 1)[None] * last[:, None]
    i = np.minimum(at.astype(int), seg - 1)
    f, row = (at - i)[..., None], np.arange(len(C))[:, None]
    long = L * last / seg > 0.055
    C, O, L = C[row, i] * (1 - f) + C[row, i + 1] * f, O[row, i] * (1 - f) + O[row, i + 1] * f, L * last / seg
    O /= np.maximum(np.linalg.norm(O, axis=2, keepdims=True), 1e-9)
    C, O, L = C[long], O[long], L[long]
    # curls: the locks swing from side to side, more and more towards their ends
    T = np.gradient(C, axis=1)
    side = np.cross(T, O)
    side /= np.maximum(np.linalg.norm(side, axis=2, keepdims=True), 1e-9)
    s = np.linspace(0, 1, seg + 1)[None] * L[:, None]
    turn = rng.uniform(0, 6.28, len(C))[:, None] + s * rng.uniform(44, 62, len(C))[:, None]
    big = (0.0075 * step(0.04, 0.16, L)[:, None] * step(0.02, 0.12, s) * rng.uniform(0.6, 1.3, len(C))[:, None])[..., None]
    C = C + side * np.sin(turn)[..., None] * big + O * (0.5 + 0.5 * np.cos(turn))[..., None] * big * 0.8
    w = (width * rng.uniform(0.65, 1.25, n))[ok][long]
    if hat is not None:  # nothing goes through the hat
        from scipy.spatial import cKDTree
        x, m = hat
        k = cKDTree(x).query(C)[1]
        inside = (((C - x[k]) * m[k]).sum(-1) < -0.003).all(1)
        C, O, w = C[inside], O[inside], w[inside]
    return C, O, w


def chin_hair(S, solid, eyes, n=84, seg=3, width=0.0120, seed=15):
    """The pale tuft under the chin, longer than the rest of the beard."""
    import hair as h
    import skinpaint
    sheet = skinpaint.Sheet(S.P, S.N, S.mask)
    area = skinpaint.beard_area(sheet, eyes) * step(0.120, 0.060, sheet.w) * step(0.52, 0.58, sheet.u)
    u, v = h.scatter(S, area, n, seed)
    rng = np.random.default_rng(seed)
    p, nr, *_ = S.at(u, v)
    mid = step(0.055, 0.0, np.abs(p[:, 0]))
    way = np.stack([0.5 * p[:, 0] / 0.07, np.full(n, -0.55), np.full(n, -0.85)], 1) + nr * 0.3 + rng.normal(0, 0.10, (n, 3))
    lay = 0.005 + 0.020 * rng.random(n) ** 0.9 * (0.55 + 0.45 * mid)
    C, O, L = falling(solid, p + nr * 0.0005, way, rng.uniform(0.018, 0.033, n) * (0.62 + 0.38 * mid), lay, np.tile([0, -0.6, -0.2], (n, 1)), rng.uniform(0.20, 0.50, n), seed, seg)
    O = O + (0, -0.8, 0)
    return C, O / np.linalg.norm(O, axis=2, keepdims=True), width * rng.uniform(0.6, 1.2, n)


def hangs(H, x, names):
    """build.py asks this for hair that reaches below the chin: it goes with the head where it grows, and lower down it lies on the collar."""
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    f = step(eyes[2] - 0.065, eyes[2] - 0.145, np.asarray(x)[:, 2]) * step(eyes[1] + 0.03, eyes[1] + 0.08, np.asarray(x)[:, 1])
    W = np.zeros((len(x), len(names)))
    W[:, names.index("head")] = 1 - 0.70 * f
    W[:, names.index("neck_01")] = 0.35 * f
    W[:, names.index("spine_03")] = 0.35 * f
    return W


def hair(H, P, N, mask, hat=None):
    """Every hair mesh of Old Crow."""
    import hair as h
    S = h.Head(P, N, mask)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    solid = Solid(H)
    grey = h.DENSE[:3] + h.DENSE[:3] + h.THIN[:3]
    brows = list(h.brows(S, n=100, length=0.0180, **BROW))
    k = ~((brows[0][:, 0, 0] < 0.004) & (brows[0][:, :, 2].min(1) < eyes[2] + 0.050))  # the right brow is under the patch
    return [h.ribbons("brows", *(q[k] for q in brows), h.BROW, seed=1, twist=0.8),
            # white on the chin, still half brown on the cheeks, where it is short
            h.ribbons("beard", *h.beard(S, eyes, n=270, chin=0.026, cheek=0.017, width=0.0074, thick=0.014, wave=0.30, seg=3, area=lambda q: step(0.125, 0.090, q.w)), h.DENSE[:2] + h.THIN[:3] + h.THIN[:3], seed=5, twist=0.30, puff=0.85),
            h.ribbons("cheeks", *h.beard(S, eyes, n=260, chin=0.016, cheek=0.014, width=0.0066, thick=0.007, wave=0.30, seg=2, seed=7, area=lambda q: step(0.090, 0.125, q.w)), h.THIN[:3], seed=8, twist=0.30, puff=0.9),
            h.ribbons("chin", *chin_hair(S, solid, eyes), grey, seed=6, twist=0.30, taper=0.6, puff=0.85),
            h.ribbons("moustache", *h.moustache(S, n=225, length=0.022, half=0.066, width=0.0048, thick=0.0085, droop=1.25), h.DENSE[:1] + h.THIN[:3] + h.THIN[3:6], seed=2, twist=0.35, puff=0.85),
            h.ribbons("hair", *long_hair(S, solid, eyes, hat), h.DENSE[3:7] + h.DENSE[3:7] + h.DENSE[3:7] + h.THIN[3:7], seed=3, twist=0.30, taper=0.5, puff=0.65),
            h.ribbons("lashes", *h.lashes(H, n=14), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
