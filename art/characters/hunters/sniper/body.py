"""The American Sniper: a broad, weathered man of about thirty-eight with a full, trimmed beard."""
from girth import sized
from skinpaint import step

BODY = dict(tall=1.85, gender=1.0, age=0.60, muscle=0.96, weight=0.66, ideal=0.78, height=0.60, race={"caucasian": 1.0})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 44, "shoulders": 56, "chest": 115, "waist": 92, "hips": 104, "upper arm": 40.5, "forearm": 33.5, "wrist": 19.2, "palm": 9.5, "hand": 19.8,
        "thigh": 63, "knee": 41.5, "calf": 42.5, "ankle": 25}
SHAPE = {
    "head/head-rectangular": 0.25, "head/head-square": 0.15, "head/head-fat": -0.15,
    "forehead/forehead-trans": -0.05, "forehead/forehead-temple": -0.10,
    "eyebrows/eyebrows-trans-forward": 0.40, "eyebrows/eyebrows-trans-down": 0.35, "eyebrows/eyebrows-angle-down": 0.25,
    "eyes/*-eye-eyefold-down": 0.35, "eyes/*-eye-bag": 0.30, "eyes/*-eye-height2": -0.15, "eyes/*-eye-push1-in": 0.15,
    "nose/nose-hump": 0.15, "nose/nose-scale-vert": 0.15, "nose/nose-scale-horiz": -0.15, "nose/nose-volume": -0.10,
    "cheek/*-cheek-bones": 0.45, "cheek/*-cheek-inner": -0.25,
    "chin/chin-width": 0.35, "chin/chin-prominent": 0.20, "chin/chin-bones": 0.35,
    "mouth/mouth-laugh-lines-in": 0.25, "mouth/mouth-scale-horiz": 0.05,
    "neck/neck-scale-horiz": 0.15, "torso/torso-muscle-pectoral": 0.25, "torso/torso-vshape": 0.15, "arms/*-upperarm-shoulder-muscle": 0.30,
    "asym/asym-brown-1-l": 0.20, "asym/asym-nose-1-r": 0.15, "asym/asym-jaw-1-l": 0.10,
}


def person():
    return sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)


# the hair on his forehead starts high, as the opening of the cap shows
LINE = ((0, 0.085), (16, 0.085), (30, 0.090), (40, 0.088), (50, 0.076), (62, 0.045), (70, 0.012), (76, -0.036), (86, -0.040), (90, 0.018), (112, 0.016), (117, -0.020), (128, -0.066), (180, -0.080))
SKIN = dict(hairline=LINE, arms=(0.70, 1.02), base="#b98868", age=0.72, red=0.34, sun=0.8, freckles=0.35, stubble=0, white="#4a3729", lips="#99604f", scar=False, frown=0.9,
            scalp="#3a2a1e", scalp_hair=(("#241810", 30000, 0.85), ("#4f3a29", 16000, 0.70), ("#7a6350", 3000, 0.5)))
EYES = dict(dark="#2a3a44", mid="#587284", light="#9db4bd", amber=0.15)
HAIR = dict(dark="#2b1d13", light="#7a5c41", grey="#a89580", greys=0.13, roots=0.38, tips=0.35)


def short(q):
    """Short locks need only half of the joints."""
    C, N, w = q
    return C[:, ::2], N[:, ::2], w


def hair(H, P, N, mask, hat=None):
    """Every hair mesh: short hair under the cap, and a trimmed beard of three centimetres that joins it in front of the ears."""
    import hair as h
    from hunters.sniper import headgear
    S = h.Head(P, N, mask)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    cap = headgear.Cap(H).shade()
    return [h.ribbons("brows", *short(h.brows(S, n=90, length=0.0125)), h.BROW, seed=1, twist=0.55),
            h.ribbons("beard", *short(h.beard(S, eyes, n=620, chin=0.028, cheek=0.024, width=0.0074, thick=0.0085, wave=0.20, area=lambda s: step(0.165, 0.130, s.w))), h.DENSE + h.THIN, seed=5, twist=0.22, puff=0.95),
            h.ribbons("sideburns", *short(h.beard(S, eyes, n=420, chin=0.026, cheek=0.022, width=0.0100, thick=0.005, wave=0.14, seed=6, area=lambda s: step(0.115, 0.150, s.w))), h.DENSE[:4] + h.THIN, seed=6, twist=0.12, puff=0.95),
            h.ribbons("moustache", *short(h.moustache(S, n=290, length=0.019, half=0.066, width=0.0046, thick=0.0028, low=0.460)), h.DENSE + h.THIN, seed=2, twist=0.20, puff=0.95),
            h.ribbons("hair", *short(h.sides(S, eyes, n=330, line=LINE, width=0.0105, length=0.028, gap=0.0045, below=eyes[2] + 0.050, hat=cap)), h.DENSE + h.THIN, seed=3, twist=0.07, puff=0.95),
            h.ribbons("front hair", *headgear.front_hair(S, eyes, LINE, cap), h.DENSE + h.THIN, seed=8, twist=0.07, puff=0.95),
            h.ribbons("lashes", *h.lashes(H, n=10), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
