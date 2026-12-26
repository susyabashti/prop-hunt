"""Nonna: a grandmother of about seventy-two."""
import numpy as np

from girth import sized

BODY = dict(tall=1.60, gender=0.0, age=0.92, muscle=0.62, weight=0.84, ideal=0.45, height=0.42, race={"caucasian": 1.0})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 36.5, "shoulders": 46, "chest": 107, "waist": 96, "hips": 112, "upper arm": 35.5, "forearm": 29, "wrist": 18, "palm": 8.6, "hand": 18,
        "thigh": 64, "knee": 42, "calf": 41, "ankle": 25.5}
SHAPE = {
    "head/head-round": 0.40, "head/head-fat": 0.15, "head/head-scale-vert": -0.15, "head/head-scale-horiz": -0.15,
    "forehead/forehead-scale-vert": -0.20,
    "eyebrows/eyebrows-trans-forward": -0.45, "eyebrows/eyebrows-angle-down": 0.25, "eyebrows/eyebrows-trans-up": 0.15,
    "eyes/*-eye-eyefold-down": 0.40, "eyes/*-eye-bag": 0.30, "eyes/*-eye-height2": -0.10, "eyes/*-eye-scale": 0.25,
    "nose/nose-hump": 0.12, "nose/nose-volume": -0.15, "nose/nose-point-down": 0.10, "nose/nose-scale-horiz": -0.20,
    "cheek/*-cheek-bones": 0.35, "cheek/*-cheek-volume": 0.45, "cheek/*-cheek-trans-down": 0.10,
    "chin/chin-width": -0.55, "chin/chin-jaw-drop": 0.05, "chin/chin-bones": -0.35,
    "mouth/mouth-laugh-lines-in": 0.30, "mouth/mouth-upperlip-volume": 0.0, "mouth/mouth-lowerlip-volume": 0.10, "mouth/mouth-angles-up": 0.50, "mouth/mouth-scale-horiz": -0.12,
    "neck/neck-double": 0.20, "neck/neck-scale-horiz": -0.20, "ears/*-ear-scale": -0.05,
    "asym/asym-brown-1-l": 0.20, "asym/asym-nose-1-r": 0.15, "asym/asym-jaw-1-l": 0.15,
}


def person():
    return sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)


# where the hair is gathered, from the middle between the eyes
BUN = (0, 0.164, 0.028)
HAIRLINE = ((0, 0.066), (22, 0.068), (38, 0.066), (50, 0.050), (60, 0.026), (68, 0.000), (76, -0.022), (86, -0.018), (92, 0.012), (112, 0.012), (120, -0.024), (132, -0.062), (180, -0.080))


def toward_bun(P, eyes):
    d = eyes + BUN - P
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


SKIN = dict(arms=(-0.45, 0.66), base="#c6987c", age=0.92, red=0.42, sun=0.50, freckles=0.22, stubble=0, lips="#b25a52", scar=False, folds="#9a5f4c", frown=0.35,
            hairline=HAIRLINE, scalp="#a8a099", comb=toward_bun, scalp_hair=(("#6f6a66", 26000, 0.65), ("#b9b4ad", 24000, 0.70), ("#dedad3", 9000, 0.75)))
EYES = dict(dark="#2e2219", mid="#5d432c", light="#8a6a45")
HAIR = dict(dark="#5f5a56", light="#a39d96", grey="#d6d1c8", greys=0.34, solid=True, roots=0.22)

HAIR_ONE_SIDED = True  # a closed layer lies under the locks, so their undersides never need to show


def hair(H, P, N, mask, hat=None):
    import hair as h
    S = h.Head(P, N, mask)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    coil, inside = h.bun(eyes + BUN + (0, 0.017, 0.002), (0, 1, 0.10), 0.040)
    return [h.ribbons("brows", *h.brows(S, n=90, length=0.0085, width=0.0026, thick=(0.0075, 0.0080, 0.0065, 0.0050, 0.003)), h.BROW, seed=1, twist=0.3, puff=1.0),
            h.ribbons("lashes", *h.both(*h.lashes(H)), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2),
            h.ribbons("hair", *h.swept(S, eyes, eyes + BUN, n=358, line=HAIRLINE, width=0.0135, seg=7, volume=0.019, gap=0.0035, low=0.92), h.DENSE[:7], seed=3, twist=0.05, taper=0.35, puff=0.9),
            h.ribbons("bun", *coil, h.DENSE[:7], seed=5, twist=0.10, taper=0.4, puff=0.6), h.solid("bun core", *inside),
            h.solid("hair under", *h.cap(S, eyes, eyes + BUN, line=HAIRLINE, gap=0.0035, volume=0.019))]
