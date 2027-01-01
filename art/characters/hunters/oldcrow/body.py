"""Old Crow: a rider of about sixty-five, lean in the face and heavy in the body. The face is our own: a long skull, a hooked nose, pale eyes."""
import numpy as np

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
    "eyes/*-eye-eyefold-down": 0.55, "eyes/*-eye-bag": 0.70, "eyes/*-eye-push1-in": 0.35, "eyes/*-eye-height2": -0.05,
    "nose/nose-hump": 0.85, "nose/nose-curve-convex": 0.45, "nose/nose-scale-vert": 0.05, "nose/nose-scale-depth": -0.45, "nose/nose-scale-horiz": 0.05, "nose/nose-point-down": 0.35,
    "cheek/*-cheek-bones": 0.80, "cheek/*-cheek-inner": -0.60, "cheek/*-cheek-volume": -0.60,
    "chin/chin-width": -0.15, "chin/chin-bones": 0.20, "chin/chin-prominent": 0.25,
    "mouth/mouth-laugh-lines-in": 0.60, "mouth/mouth-scale-horiz": -0.05, "mouth/mouth-upperlip-volume": -0.30, "mouth/mouth-lowerlip-volume": -0.15,
    "ears/*-ear-scale": 0.25,
    # nobody is symmetrical
    "asym/asym-nose-1-l": 0.35, "asym/asym-brown-1-r": 0.25, "asym/asym-jaw-1-r": 0.20,
}


def person():
    return sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)


SKIN = dict(arms=(0.72, 1.02), base="#b58466", like="#c79a7c", age=1.25, red=0.72, sun=1.0, freckles=0.35, stubble=0.35, stubble_color="#8d8479", lips="#96604f", scar=False, frown=1.0, grime=0.20, folds="#70402f",
            white="#a39b8e", scalp="#6a5647",
            beard_hair=(("#c9c2b5", 26000, 0.75), ("#8a8175", 15000, 0.60), ("#e6e1d6", 7000, 0.60)),
            scalp_hair=(("#4a3b2e", 26000, 0.80), ("#85705a", 12000, 0.60), ("#b3a795", 5000, 0.60)))
EYES = dict(dark="#3c5560", mid="#86a5ae", light="#c6d6d3", amber=0.05, white="#c2b4a6")
# the long hair is still brown, the beard is grey
HAIR = dict(dark="#6f675c", light="#d3ccbf", grey="#e6e1d6", greys=0.14, roots=0.30, waves=0.110, paler=((3, 4, 5, 6), "#35261b", "#80603f"))
HAIR_ROUGH = 0.52
END = 0.152  # how far below the eyes the long hair reaches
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


def long_hair(S, solid, eyes, n=196, seg=9, width=0.0235, seed=3, brim=0.050):
    """Grey-brown hair in loose waves from under the hat, over the ears and down to the collar."""
    import hair as h
    import skinpaint
    sheet = skinpaint.Sheet(S.P, S.N, S.mask)
    z = S.P[..., 2] - eyes[2]
    dens = np.maximum(skinpaint.hair_area(sheet, eyes, LINE), 0) * step(brim + 0.014, brim + 0.004, z)
    u, v = h.scatter(S, dens, n, seed)
    rng = np.random.default_rng(seed)
    p, nr, *_ = S.at(u, v)
    a = np.arctan2(p[:, 0], eyes[1] + 0.09 - p[:, 1])
    s = np.sign(a)
    front = step(1.70, 1.25, np.abs(a) + rng.normal(0, 0.10, n))
    way = np.stack([0.06 * s, 0.42 - 0.05 * front, np.full(n, -0.80)], 1) + nr * 0.22 + rng.normal(0, 0.09, (n, 3))  # combed back behind the ears
    lay = 0.003 + 0.022 * rng.random(n) ** 1.1
    lean = np.stack([0.05 * s, 0.6 + 0 * s, np.full(n, -0.2)], 1)
    end = eyes[2] - END + rng.uniform(-0.022, 0.055, n) + 0.030 * front
    C, O, L = falling(solid, p + nr * 0.0005, way, rng.uniform(0.13, 0.26, n), lay, lean, rng.uniform(0.28, 0.55, n), seed, seg, end=end, pull=0.42)
    ok = (L > 0.035) & (np.abs(C[:, :, 0]).max(1) < 0.116) & (C[:, :, 1].min(1) > eyes[1] + 0.045)  # none in front of the ears, over the cheeks
    C, O, L = C[ok], O[ok], L[ok]
    # curls: the locks swing from side to side, more and more towards their ends
    T = np.gradient(C, axis=1)
    side = np.cross(T, O)
    side /= np.maximum(np.linalg.norm(side, axis=2, keepdims=True), 1e-9)
    s = np.linspace(0, 1, seg + 1)[None] * L[:, None]
    turn = rng.uniform(0, 6.28, len(C))[:, None] + s * rng.uniform(52, 74, len(C))[:, None]
    big = (0.0085 * step(0.02, 0.12, s) * rng.uniform(0.6, 1.3, len(C))[:, None])[..., None]
    C = C + side * np.sin(turn)[..., None] * big + O * (0.5 + 0.5 * np.cos(turn))[..., None] * big * 0.8
    return C, O, (width * rng.uniform(0.65, 1.25, n))[ok]


def chin_hair(S, solid, eyes, n=78, seg=4, width=0.0140, seed=15):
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
    C, O, L = falling(solid, p + nr * 0.0005, way, rng.uniform(0.026, 0.050, n) * (0.62 + 0.38 * mid), lay, np.tile([0, -0.6, -0.2], (n, 1)), rng.uniform(0.20, 0.50, n), seed, seg)
    O = O + (0, -0.8, 0)
    return C, O / np.linalg.norm(O, axis=2, keepdims=True), width * rng.uniform(0.6, 1.2, n)


def hangs(H, x, names):
    """build.py asks this for hair that reaches below the chin: it goes with the head where it grows, and lower down it lies on the collar."""
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    f = step(eyes[2] - 0.110, eyes[2] - 0.20, np.asarray(x)[:, 2]) * step(eyes[1] + 0.03, eyes[1] + 0.08, np.asarray(x)[:, 1])
    W = np.zeros((len(x), len(names)))
    W[:, names.index("head")] = 1 - 0.55 * f
    W[:, names.index("neck_01")] = 0.35 * f
    W[:, names.index("spine_03")] = 0.20 * f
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
            h.ribbons("beard", *h.beard(S, eyes, n=430, chin=0.038, cheek=0.019, width=0.0076, thick=0.013, wave=0.22), h.DENSE[:2] + h.THIN[:3] + h.THIN[:3], seed=5, twist=0.35, puff=0.6),
            h.ribbons("chin", *chin_hair(S, solid, eyes), grey, seed=6, twist=0.35, taper=0.6, puff=0.6),
            h.ribbons("moustache", *h.moustache(S, n=140, length=0.027, half=0.066, width=0.0070, thick=0.0095, droop=1.15), h.DENSE[:3] + h.THIN[:3] + h.THIN[3:5], seed=2, twist=0.45),
            h.ribbons("hair", *long_hair(S, solid, eyes), h.DENSE[3:7] + h.DENSE[3:7] + h.THIN[3:7], seed=3, twist=0.30, taper=0.5, puff=0.65),
            h.ribbons("lashes", *h.lashes(H, n=14), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
