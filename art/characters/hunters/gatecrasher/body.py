"""The Gatecrasher: a heavy-shouldered man of about thirty-eight who was not on the guest list."""
import numpy as np

from girth import sized

BODY = dict(tall=1.85, gender=1.0, age=0.62, muscle=0.98, weight=0.60, ideal=0.85, height=0.60, race={"caucasian": 0.8, "asian": 0.2})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 45, "shoulders": 57, "chest": 119, "waist": 92, "hips": 106, "upper arm": 42.5, "forearm": 34.5, "wrist": 19.2, "palm": 9.5, "hand": 20.2,
        "thigh": 67.5, "knee": 42.5, "calf": 44, "ankle": 25.2}
SHAPE = {
    "head/head-oval": 0.25, "head/head-square": 0.20, "head/head-fat": -0.20, "head/head-back-scale-depth": 0.10,
    "forehead/forehead-temple": -0.15,
    "eyebrows/eyebrows-trans-forward": 0.30, "eyebrows/eyebrows-trans-down": 0.25, "eyebrows/eyebrows-angle-down": 0.15,
    "eyes/*-eye-eyefold-down": 0.20, "eyes/*-eye-bag": 0.15, "eyes/*-eye-push1-in": 0.10,
    "nose/nose-hump": 0.20, "nose/nose-scale-horiz": 0.10,
    "cheek/*-cheek-bones": 0.40, "cheek/*-cheek-inner": -0.20,
    "chin/chin-width": 0.35, "chin/chin-prominent": 0.15, "chin/chin-bones": 0.35,
    "neck/neck-scale-horiz": 0.15, "torso/torso-muscle-pectoral": 0.30, "torso/torso-vshape": 0.25, "arms/*-upperarm-shoulder-muscle": 0.35,
    "asym/asym-brown-1-l": 0.20, "asym/asym-nose-1-r": 0.20, "asym/asym-jaw-1-l": 0.15,
}


def person():
    return sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)


SKIN = dict(arms=(-0.45, 1.02), base="#a97a58", like="#b88868", age=0.42, red=0.30, sun=0.8, freckles=0.25, stubble=1.0, stubble_color="#2b1d15", lips="#97604f", scar=False, frown=0.8)
EYES = dict(dark="#1d120b", mid="#3f2715", light="#6b4726", amber=0.25)
HAIR = dict(dark="#1b120d", light="#4a3323", grey="#6b5a4a", greys=0.04)
SKIN["scalp"] = "#2a1c14"
SKIN["scalp_hair"] = (("#1a120d", 30000, 0.85), ("#3a281c", 14000, 0.70))


def long_hair(H, S, n=430, seg=7, width=0.0135, seed=3):
    """Dark hair combed back over the ears that ends just above the collar. The bands of the mask press it flat."""
    import hair as h
    import shell
    import skinpaint
    from hunters.gatecrasher import mask as m_
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    o, R = shell.hull(H)
    step = skinpaint.step
    sheet = skinpaint.Sheet(S.P, S.N, S.mask)
    dens = skinpaint.hair_area(sheet, eyes, skinpaint.HAIRLINE) * step(-0.075, -0.055, S.P[..., 2] - eyes[2])
    a = np.arctan2(S.P[..., 0], eyes[1] + 0.09 - S.P[..., 1])
    front = step(1.32, 1.18, np.abs(a)) * step(0.088, 0.078, S.P[..., 2] - eyes[2])
    dens = dens * (1 - front)
    rim = dens * np.maximum(step(1.55, 1.30, np.abs(a)), step(0.100, 0.090, S.P[..., 2] - eyes[2]) * step(1.4, 1.2, np.abs(a)))
    k = n // 4
    u, v = (np.concatenate(q) for q in zip(h.scatter(S, dens, n - k, seed), h.scatter(S, rim, k, seed + 1)))
    rng = np.random.default_rng(seed)
    p, nr, *_ = S.at(u, v)
    lay = rng.random(n)  # 0 lies on the skin, 1 on top
    end = eyes[2] + rng.uniform(-0.014, 0.010, n)
    where = lambda q: (np.arctan2(q[:, 0] - o[0], o[1] - q[:, 1]), np.arcsin(np.clip((q[:, 2] - o[2]) / np.linalg.norm(q - o, axis=1), -1, 1)))
    ph, amp = rng.uniform(0, 6.28, n), rng.uniform(0.10, 0.30, n)
    path, left = [p + nr * 0.0005], np.ones(n, bool)
    for i in range(70):
        q = path[-1]
        az, el = where(q)
        s = np.abs(az)
        fwd = step(2.15, 1.25, s) + step(0.9, 1.3, el)
        d = np.stack([0.10 * np.sign(q[:, 0]) + 0 * az, np.clip(fwd, 0, 1), -(0.22 + 1.0 * step(1.15, 2.0, s))], 1)
        side = np.cross(d, q - o)
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        d = d / np.linalg.norm(d, axis=1, keepdims=True) + side * (amp * np.sin(ph + i * 0.35))[:, None]
        r_ = (q - o) / np.linalg.norm(q - o, axis=1, keepdims=True)
        d = d - r_ * (d * r_).sum(1, keepdims=True)
        q = q + d / np.linalg.norm(d, axis=1, keepdims=True) * 0.0058
        az, el = where(q)
        z = q[:, 2] - eyes[2]
        gap = (0.0022 + 0.0105 * lay) * min(1, 0.35 + i / 9)
        band = np.minimum(np.abs(z - m_.over_hair(az)), np.where(z > 0.02, np.abs(q[:, 0]), 9))
        gap = np.minimum(gap, 0.0040 + 0.35 * np.clip(band - 0.013, 0, 1))
        r_ = (q - o) / np.linalg.norm(q - o, axis=1, keepdims=True)
        rad = R(np.stack([el, az], 1)) + gap
        low = step(-0.060, -0.100, z)  # below the skull the hair hangs instead of following the neck
        rad = rad * (1 - 0.5 * low) + 0.5 * low * np.maximum(rad, np.linalg.norm(path[-1] - o, axis=1))
        q = o + r_ * rad[:, None]
        stop = end - np.interp(np.abs(az), [1.2, 1.7, 2.3, np.pi], [0.095, 0.122, 0.112, 0.092])
        left = left & (q[:, 2] > stop)
        path.append(np.where(left[:, None], q, path[-1]))
    X = np.stack(path, 1)
    L = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(X, axis=1), axis=2), 1)], 1)
    C = np.zeros((n, seg + 1, 3))
    for i in range(n):
        m = np.r_[True, np.diff(L[i]) > 1e-7]
        t = np.linspace(0, L[i, -1], seg + 1)
        for j in range(3):
            C[i, :, j] = np.interp(t, L[i, m], X[i, m, j])
    ok = L[:, -1] > 0.022
    Nm = C - o
    Nm[..., 2] *= 0.6
    return C[ok], (Nm / np.linalg.norm(Nm, axis=2, keepdims=True))[ok], (width * rng.uniform(0.75, 1.25, n))[ok]


def hair(H, P, N, mask, hat=None):
    """Every hair mesh of the Gatecrasher. The mask hides his brows."""
    import hair as h
    S = h.Head(P, N, mask)
    return [h.ribbons("hair", *long_hair(H, S), h.DENSE + h.THIN[:3], seed=3, twist=0.10, taper=0.45),
            h.ribbons("lashes", *h.lashes(H), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
