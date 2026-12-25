"""Nonna: a grandmother of about seventy-two."""
import numpy as np

from human import Human

BODY = dict(tall=1.60, gender=0.0, age=0.92, muscle=0.50, weight=0.76, ideal=0.40, height=0.42, race={"caucasian": 1.0})
SHAPE = {
    "head/head-round": 0.45, "head/head-fat": 0.30, "head/head-scale-vert": -0.20,
    "forehead/forehead-scale-vert": -0.25,
    "eyebrows/eyebrows-trans-forward": -0.25, "eyebrows/eyebrows-angle-down": 0.10,
    "eyes/*-eye-eyefold-down": 0.35, "eyes/*-eye-bag": 0.35, "eyes/*-eye-height2": 0.15, "eyes/*-eye-scale": 0.10,
    "nose/nose-hump": 0.20, "nose/nose-volume": 0.05, "nose/nose-point-down": 0.20, "nose/nose-scale-horiz": 0.05,
    "cheek/*-cheek-bones": 0.30, "cheek/*-cheek-volume": 0.40, "cheek/*-cheek-trans-down": 0.25,
    "chin/chin-prominent": 0.15, "chin/chin-width": -0.25, "chin/chin-jaw-drop": 0.15,
    "mouth/mouth-laugh-lines-in": 0.40, "mouth/mouth-upperlip-volume": -0.35, "mouth/mouth-lowerlip-volume": -0.20, "mouth/mouth-angles-up": 0.35, "mouth/mouth-scale-horiz": -0.10,
    "neck/neck-double": 0.30, "ears/*-ear-scale": 0.15,
    "asym/asym-brown-1-l": 0.20, "asym/asym-nose-1-r": 0.15, "asym/asym-jaw-1-l": 0.15,
}


def person():
    return Human(shape={k: v for k, v in SHAPE.items() if v}, **BODY)


# where the hair is gathered, from the middle between the eyes
BUN = (0, 0.164, 0.028)
HAIRLINE = ((0, 0.066), (22, 0.068), (38, 0.066), (50, 0.050), (60, 0.026), (68, 0.000), (76, -0.022), (86, -0.018), (92, 0.012), (112, 0.012), (120, -0.024), (132, -0.062), (180, -0.080))


def toward_bun(P, eyes):
    d = eyes + BUN - P
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


SKIN = dict(base="#c6987c", age=0.92, red=0.42, sun=0.50, freckles=0.22, stubble=0, lips="#a4635a", scar=False, folds="#9a5f4c", frown=0.35,
            hairline=HAIRLINE, scalp="#a8a099", comb=toward_bun, scalp_hair=(("#6f6a66", 26000, 0.65), ("#b9b4ad", 24000, 0.70), ("#dedad3", 9000, 0.75)))
EYES = dict(dark="#2e2219", mid="#5d432c", light="#8a6a45")
HAIR = dict(dark="#827d78", light="#bfbab3", grey="#dedad2", greys=0.40, solid=True, roots=0.22)


def hair(H, P, N, mask, hat=None):
    import hair as h
    S = h.Head(P, N, mask)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    coil, inside = h.bun(eyes + BUN + (0, 0.017, 0.002), (0, 1, 0.10), 0.040)
    return [h.ribbons("brows", *h.brows(S, n=110, length=0.0090, width=0.0028), h.BROW, seed=1, twist=0.3, puff=1.0),
            h.ribbons("lashes", *h.lashes(H), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2),
            h.ribbons("hair", *h.swept(S, eyes, eyes + BUN, n=460, line=HAIRLINE, width=0.014, volume=0.011), h.DENSE[:7], seed=3, twist=0.06, taper=0.35, puff=0.75),
            h.ribbons("bun", *coil, h.DENSE[:7], seed=5, twist=0.10, taper=0.4, puff=0.6), h.solid("bun core", *inside)]
