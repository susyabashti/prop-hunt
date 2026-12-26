"""The Tinker: a quick, tall mechanic of about twenty-eight."""
import numpy as np

from girth import sized

BODY = dict(tall=1.76, gender=0.0, age=0.53, muscle=0.80, weight=0.52, ideal=0.72, height=0.55, race={"african": 1.0})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 35.5, "shoulders": 47.5, "chest": 101, "waist": 79, "hips": 106, "upper arm": 34, "forearm": 28.5, "wrist": 17.2, "palm": 8.6, "hand": 18,
        "thigh": 63, "knee": 40.5, "calf": 41, "ankle": 24}
SHAPE = {
    "head/head-oval": 0.45, "head/head-fat": 0.05, "head/head-scale-horiz": -0.15, "forehead/forehead-scale-vert": -0.10,
    "eyebrows/eyebrows-angle-up": 0.10, "eyebrows/eyebrows-trans-forward": -0.40, "eyebrows/eyebrows-trans-up": 0.20,
    "eyes/*-eye-scale": 0.32, "eyes/*-eye-corner2-up": 0.30, "eyes/*-eye-height2": -0.30, "eyes/*-eye-eyefold-up": 0.15,
    "nose/nose-volume": -0.30, "nose/nose-scale-horiz": -0.30, "nose/nose-scale-vert": -0.10, "nose/nose-point-up": 0.15,
    "cheek/*-cheek-bones": 0.45, "cheek/*-cheek-volume": 0.20,
    "chin/chin-width": -0.75, "chin/chin-triangle": 0.35, "chin/chin-jaw-drop": -0.20, "chin/chin-bones": -0.35, "chin/chin-height": -0.25,
    "mouth/mouth-angles-up": 0.45, "mouth/mouth-lowerlip-volume": 0.20, "mouth/mouth-upperlip-volume": 0.20, "mouth/mouth-cupidsbow": 0.30, "mouth/mouth-scale-horiz": -0.20,
    "neck/neck-scale-horiz": -0.20, "ears/*-ear-scale": -0.10,
    "asym/asym-brown-1-l": 0.15, "asym/asym-nose-1-r": 0.10, "asym/asym-jaw-1-l": 0.10,
}


def person():
    return sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)


# where each half of the hair is tied, and the middle of its puff, from the middle between the eyes
TIE, PUFF, R = np.array((0.058, 0.118, 0.080)), np.array((0.099, 0.128, 0.110)), 0.063
HAIRLINE = ((0, 0.071), (22, 0.072), (38, 0.068), (50, 0.052), (60, 0.028), (68, 0.002), (76, -0.020), (86, -0.016), (92, 0.012), (112, 0.012), (120, -0.024), (132, -0.058), (180, -0.072))


def toward_ties(P, eyes):
    s = np.where(P[..., :1] >= 0, 1.0, -1.0)
    d = eyes + TIE * np.concatenate([s, np.ones_like(s), np.ones_like(s)], -1) - P
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


SKIN = dict(arms=(-0.45, 1.02), base="#7a4f37", like="#c08a6c", age=0.10, red=0.18, sun=0.35, freckles=0.30, stubble=0, lips="#7e453d", full=0.015, scar=False, folds="#7d4a38", frown=0.0,
            hairline=HAIRLINE, scalp="#1d1310", comb=toward_ties, scalp_hair=(("#1a1210", 30000, 0.85), ("#2f211b", 14000, 0.70)))
BROW = dict(arch=((0.205, 0.027), (0.190, 0.055), (0.184, 0.085), (0.193, 0.112), (0.207, 0.132)), thick=(0.0065, 0.0080, 0.0068, 0.0050, 0.003))
SKIN["rim"] = ("#140b09", 0.92, 0.5, 0.0026)
SKIN["brow"] = ("#1c1210", 0.62, BROW["arch"], [q * 1.05 for q in BROW["thick"]])
EYES = dict(dark="#150c07", mid="#2e1b0f", light="#5a3a1f", amber=0.12, white="#a89c90")
HAIR = dict(dark="#120c0a", light="#3b2a22", grey="#5a4030", greys=0.03, solid=True, roots=0.22, coils=(3, 4, 5, 6))

HAIR_ROUGH = 0.62


def hair(H, P, N, mask, hat=None):
    import hair as h
    S = h.Head(P, N, mask)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    out = [h.ribbons("brows", *h.brows(S, n=150, length=0.0085, width=0.0034, **BROW), h.BROW, seed=1, twist=0.3, puff=1.0),
           h.ribbons("lashes", *h.lashes(H, long=1.2, width=0.0044), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2),
           h.ribbons("hair", *h.swept(S, eyes, eyes + TIE, n=380, line=HAIRLINE, width=0.0110, seg=5, volume=0.003, gap=0.0016, part=0.0022, wild=0.04), h.DENSE[:3], seed=3, twist=0.05, taper=0.35, puff=0.9)]
    for k, s in enumerate((1, -1)):
        coil, inside = h.puff(eyes + PUFF * (s, 1, 1), R, seed=9 + k)
        out += [h.ribbons("hair puff", *coil, h.DENSE[3:7], seed=5 + k, twist=0.5, taper=-0.15, puff=0.97), h.solid("hair core", *inside)]
    return out
