"""No Name: a lean, weathered man of about fifty who has slept outdoors for most of them. The face is our own."""
import numpy as np

from girth import sized
from skinpaint import step

BODY = dict(tall=1.86, gender=1.0, age=0.70, muscle=0.92, weight=0.50, ideal=0.90, height=0.64, race={"caucasian": 1.0})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 41.5, "shoulders": 55, "chest": 110, "waist": 88, "hips": 100, "upper arm": 38.5, "forearm": 32, "wrist": 18.6, "palm": 9.4, "hand": 20,
        "thigh": 59.5, "knee": 40, "calf": 40, "ankle": 24.5}
SHAPE = {
    "head/head-rectangular": 0.45, "head/head-fat": -0.35, "head/head-scale-vert": 0.12,
    "forehead/forehead-temple": -0.25, "forehead/forehead-trans": -0.05,
    "eyebrows/eyebrows-trans-forward": 0.55, "eyebrows/eyebrows-trans-down": 0.45, "eyebrows/eyebrows-angle-down": 0.40,
    "eyes/*-eye-eyefold-down": 0.25, "eyes/*-eye-bag": 0.40, "eyes/*-eye-push1-in": 0.25, "eyes/*-eye-height2": -0.10, "eyes/*-eye-height3": -0.02,
    "nose/nose-hump": 0.35, "nose/nose-scale-vert": 0.20, "nose/nose-scale-horiz": 0.02, "nose/nose-point-down": 0.10, "nose/nose-point-width": 0.10,
    "cheek/*-cheek-bones": 0.70, "cheek/*-cheek-inner": -0.50, "cheek/*-cheek-volume": -0.45,
    "chin/chin-width": 0.25, "chin/chin-bones": 0.45, "chin/chin-prominent": 0.30,
    "mouth/mouth-laugh-lines-in": 0.35, "mouth/mouth-angles-up": 0.20, "mouth/mouth-scale-horiz": 0.05, "mouth/mouth-upperlip-volume": -0.25, "mouth/mouth-lowerlip-volume": -0.10,
    # a nose that was broken once, and one brow lower than the other from squinting into the sun
    "asym/asym-nose-1-l": 0.45, "asym/asym-brown-1-r": 0.40, "asym/asym-jaw-1-l": 0.20,
}


def person():
    return sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)


LINE = ((0, 0.072), (22, 0.073), (36, 0.074), (48, 0.058), (60, 0.026), (70, -0.010), (78, -0.034), (86, -0.036), (90, 0.012), (112, 0.008), (117, -0.026), (128, -0.072), (180, -0.090))
BROW = dict(arch=((0.221, 0.020), (0.208, 0.050), (0.198, 0.085), (0.201, 0.113), (0.212, 0.132)), thick=(0.0110, 0.0125, 0.0110, 0.0085, 0.0050))
SKIN = dict(base="#a6785b", like="#c08a68", age=1.25, red=0.34, sun=1.0, freckles=0.50, stubble=0, lips="#865a4b", scar=False, frown=1.0, grime=0.30, folds="#743f2b",
            white="#4a3628", hairline=LINE, scalp="#3c2c21", brow=("#2b1f18", 0.45, BROW["arch"], BROW["thick"]),
            lip_hair=("#4a3628", ("#2a1e16", 5200, 0.85), ("#6a4f3a", 2200, 0.60), ("#a79a88", 700, 0.55)),
            scalp_hair=(("#2a1e16", 26000, 0.80), ("#6a4f3a", 13000, 0.60), ("#a79a88", 2500, 0.55)))
EYES = dict(dark="#33403c", mid="#6c8078", light="#a5b3a0", amber=0.30, white="#beb3a5")
GREY = (5, 6)  # which locks of the hair's picture are grey: for the chin
# the upper row of that picture is for his head, the lower one for the beard, where single hairs are seen
HAIR = dict(dark="#1a100a", light="#56371f", grey="#857a6c", greys=0.035, roots=0.12, waves=0.05, clump=0.25, paler=(GREY, "#5a5047", "#a89f93"),
            strands=((120, 2.0), (105, 2.2), (125, 1.9), (100, 2.2), (110, 2.1)) + ((40, 2.4),) * 3 + ((13, 3.8), (11, 4.0), (14, 3.4), (10, 4.2), (12, 3.8), (12, 3.6), (10, 3.8), (9, 3.6)))
HAIR_ROUGH = 0.58


class Solid:
    """What his hair falls on: his own head and neck, and the neckerchief once it is made."""

    def __init__(self, H):
        import cloth
        from scipy.spatial import cKDTree
        x, F, _ = cloth.surface(H, 2, lambda p, q: p[2] > H.joint("neck")[2] - 0.10)
        x, F = cloth.compact(x, F)[:2]
        self.part = [(cKDTree(x), x, cloth.normals(x, F))]

    from hunters.blackbeard.body import Solid as _S
    outside = _S.outside


def locks(H, S, eyes, n=165, seg=9, width=0.0300, seed=3, brim=0.050):
    """Wavy brown hair under the hat: pushed behind the ears, curling out at the nape, and loose in front of the ears."""
    import hair as h
    import skinpaint
    from hunters.blackbeard.body import falling
    sheet = skinpaint.Sheet(S.P, S.N, S.mask)
    z = S.P[..., 2] - eyes[2]
    dens = np.maximum(skinpaint.hair_area(sheet, eyes, LINE), 0) * step(brim + 0.016, brim + 0.004, z)
    a = np.abs(np.arctan2(S.P[..., 0], eyes[1] + 0.09 - S.P[..., 1]))
    dens = dens * (0.75 + 0.9 * step(1.75, 1.35, a))
    u, v = h.scatter(S, dens, n, seed)
    rng = np.random.default_rng(seed)
    p, nr, *_ = S.at(u, v)
    a = np.arctan2(p[:, 0], eyes[1] + 0.09 - p[:, 1])
    s, A = np.sign(a), np.abs(a)
    front = step(1.62, 1.36, A + rng.normal(0, 0.05, n))  # the part before the ear
    side = step(2.35, 1.9, A) * (1 - front)
    way = np.stack([0.18 * s, 0.25 * front + 1.0 * side + 0.25, np.full(n, -0.85) + 0.25 * side], 1) + nr * 0.45 + rng.normal(0, 0.09, (n, 3))
    lay = 0.004 + 0.021 * rng.random(n) ** 1.1 * (1 - 0.45 * front)
    lean = np.stack([0.05 * s, 0.4 - 0.2 * front, np.full(n, -0.2)], 1)
    low = np.interp(A, [1.2, 1.5, 1.75, 2.2, 3.14], [-0.036, -0.044, -0.078, -0.100, -0.108])  # how far below the eyes it reaches
    length = np.maximum(p[:, 2] - eyes[2] - low, 0.03) * rng.uniform(0.80, 1.25, n)
    length = np.clip(length, 0.032, 0.15)
    C, O, L = falling(Solid(H), p + nr * 0.0005, way, length, lay, lean, rng.uniform(0.35, 0.75, n), seed, seg, pull=0.24)
    t = np.linspace(0, 1, seg + 1)[None, :, None]
    # soft waves as wide as a finger, the same way in neighbouring locks
    T = np.gradient(C, axis=1)
    W = np.cross(T / np.maximum(np.linalg.norm(T, axis=2, keepdims=True), 1e-9), O)
    turn = (2 * np.pi * L / rng.uniform(0.105, 0.150, n))[:, None, None] * t + (2.2 * np.sin(p @ (70.0, 50.0, 0.0)) + rng.normal(0, 0.35, n))[:, None, None]
    high = (rng.uniform(0.0050, 0.0085, n) * (1 - 0.35 * front))[:, None, None] * np.clip(t * 3, 0, 1)
    C = C + W * high * np.sin(turn) + O * high * 0.7 * (1 + np.cos(turn))
    ends = (t ** 2.5) * (rng.uniform(0.002, 0.014, n) * (1 - 0.5 * front))[:, None, None]  # the ends turn up and away
    C = C + O * ends + np.array([0, 0, 1.0]) * ends * 0.55
    ok = (skinpaint.from_ear(C, eyes) > 1.05).all(1)
    return C[ok], O[ok], (width * rng.uniform(0.6, 1.25, n))[ok]


def moustache(S, n=225, seed=2):
    """Short hair that grows down and outwards from under the nose, lies flat, covers the edge of the lip and runs into the beard at the corners."""
    import hair as h
    import skinpaint
    sheet = skinpaint.Sheet(S.P, S.N, S.mask)
    u, v = h.scatter(S, skinpaint.tache_area(sheet), n, seed)
    rng = np.random.default_rng(seed)
    w, s = np.abs(v - 0.5), np.sign(v - 0.5)
    edge = 0.470 + 0.034 * np.clip(w / 0.0575, 0, 1.4) ** 2.2
    low = np.clip((u - 0.420) / (edge - 0.420), 0, 1)  # 0 under the nose, 1 at the lip
    corner = step(0.060, 0.074, w)
    out_ = np.interp(w, [0, 0.012, 0.04, 0.07, 0.09], [0.10, 0.40, 0.80, 0.70, 0.30]) + rng.normal(0, 0.10, n)
    d = S.direction(u, v, np.ones(n), s * out_)
    L = (0.0108 - 0.0035 * low + 0.0030 * corner) * rng.uniform(0.80, 1.15, n)
    lay = 0.0008 + 0.0026 * (1 - low) * rng.random(n) * (1 - 0.5 * corner) + 0.0008 * rng.random(n)
    C, Nm = h.grow(S, u, v, d, L, 3, 0.35, 0.10, lay, seed=seed, jitter=0.06, stiff=0.7)
    return C, Nm, 0.0046 * rng.uniform(0.75, 1.15, n)


def hair(H, P, N, mask, hat=None):
    """Every hair mesh of No Name."""
    import hair as h
    S = h.Head(P, N, mask)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    brown = [h.DENSE[i] for i in range(5)]
    short = [h.THIN[i] for i in (0, 1, 2, 3, 4, 7)]
    grey = [h.THIN[i] for i in GREY]
    C, O, W = locks(H, S, eyes)
    if hat is not None:  # nothing comes up through the felt
        from scipy.spatial import cKDTree
        p = C.reshape(-1, 3)
        d, i = cKDTree(hat[0]).query(p)
        over = ((p - hat[0][i]) * hat[1][i]).sum(1) + 0.0045
        C = (p - hat[1][i] * (np.maximum(over, 0) * (d < 0.06))[:, None]).reshape(C.shape)
    chin = lambda s: step(0.585, 0.640, s.u) * step(0.085, 0.040, s.w)
    return [h.ribbons("brows", *h.brows(S, n=86, length=0.0150, **BROW), h.BROW, seed=1, twist=0.6),
            h.ribbons("beard", *h.beard(S, eyes, n=250, chin=0.014, cheek=0.008, width=0.0078, thick=0.004, wave=0.15, area=lambda s: 1 - 0.55 * chin(s)), short, seed=5, twist=0.35, puff=0.88, taper=0.3),
            h.ribbons("beard grey", *h.beard(S, eyes, n=130, chin=0.016, cheek=0.010, width=0.0072, thick=0.006, wave=0.15, seed=15, area=chin), grey * 2 + short[:2], seed=6, twist=0.35, puff=0.88, taper=0.3),
            h.ribbons("moustache", *moustache(S), short * 4 + grey, seed=2, twist=0.25, puff=0.9, taper=0.3),
            h.ribbons("hair", C, O, W, brown, seed=3, twist=0.35, taper=0.60, puff=0.8),
            h.ribbons("lashes", *h.lashes(H, n=16), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
