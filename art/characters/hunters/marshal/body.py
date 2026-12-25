"""The Marshal: a weathered lawman of about fifty."""
from girth import sized

BODY = dict(tall=1.80, gender=1.0, age=0.76, muscle=0.95, weight=0.64, ideal=0.80, height=0.55, race={"caucasian": 1.0})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 44, "shoulders": 55, "chest": 115, "waist": 92, "hips": 104, "upper arm": 40, "forearm": 33.5, "wrist": 19, "palm": 9.5, "hand": 19.8,
        "thigh": 63, "knee": 40.5, "calf": 42, "ankle": 25}
SHAPE = {
    "head/head-oval": 0.30, "head/head-rectangular": 0.20, "head/head-fat": -0.30, "head/head-back-scale-depth": 0.10,
    "forehead/forehead-trans": -0.20, "forehead/forehead-temple": -0.25,
    "eyebrows/eyebrows-trans-forward": 0.35, "eyebrows/eyebrows-trans-down": 0.25, "eyebrows/eyebrows-angle-down": 0.10,
    "eyes/*-eye-eyefold-down": 0.30, "eyes/*-eye-bag": 0.40, "eyes/*-eye-height2": 0.05, "eyes/*-eye-push1-in": 0.15,
    "nose/nose-hump": 0.45, "nose/nose-scale-vert": 0.15, "nose/nose-scale-horiz": 0.10, "nose/nose-point-down": 0.15,
    "cheek/*-cheek-bones": 0.45, "cheek/*-cheek-inner": -0.35, "cheek/*-cheek-volume": -0.35,
    "chin/chin-width": 0.35, "chin/chin-prominent": 0.30, "chin/chin-bones": 0.45, "chin/chin-cleft": 0.25,
    "mouth/mouth-laugh-lines-in": 0.35, "mouth/mouth-lowerlip-volume": -0.20, "mouth/mouth-upperlip-volume": -0.25, "mouth/mouth-scale-horiz": 0.15,
    "ears/*-ear-scale": 0.10, "neck/neck-scale-horiz": 0.15,
    # nobody is symmetrical
    "asym/asym-nose-1-l": 0.25, "asym/asym-brown-1-r": 0.25, "asym/asymm-mouth-2-l": 0.0, "asym/asym-jaw-1-r": 0.20,
}


def person():
    return sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)


SKIN = dict(arms=(0.30, 1.02), base="#b0856a", age=0.85, red=0.36, sun=1.0, freckles=0.45, stubble=1.0, stubble_color="#54402f", lips="#a2675b")
EYES = dict(dark="#33424c", mid="#64828d", light="#a9bcb8")
HAIR = dict(dark="#3f2a1a", light="#86603b", grey="#a89a88", greys=0.28)
SKIN["scalp"] = "#6b5642"


def hair(H, P, N, mask, hat=None):
    """Every hair mesh of the Marshal."""
    import hair as h
    S = h.Head(P, N, mask)
    eyes = (H.joint('l-eye') + H.joint('r-eye')) / 2
    out = [h.ribbons("brows", *h.brows(S), h.BROW, seed=1, twist=0.5), h.ribbons("moustache", *h.moustache(S), h.DENSE + h.THIN, seed=2, twist=0.45),
           h.ribbons("hair", *h.sides(S, eyes, n=640, width=0.0115, length=0.026, gap=0.0052, below=eyes[2] + 0.058, hat=hat), h.DENSE + h.THIN, seed=3, twist=0.07)]
    out.append(h.ribbons("lashes", *h.lashes(H), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2))
    return out
