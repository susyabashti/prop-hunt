"""The Harbormaster: a big, weather-beaten man of about sixty-three."""
from girth import sized
from skinpaint import step

BODY = dict(tall=1.86, gender=1.0, age=0.86, muscle=0.92, weight=0.88, ideal=0.55, height=0.70, race={"caucasian": 1.0})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 47, "shoulders": 58, "chest": 124, "waist": 109, "hips": 112, "upper arm": 42.5, "forearm": 35.5, "wrist": 20.3, "palm": 10.4, "hand": 19.6,
        "thigh": 68, "knee": 43, "calf": 44, "ankle": 26.5}
SHAPE = {
    "head/head-square": 0.35, "head/head-fat": 0.25, "head/head-scale-horiz": 0.10,
    "forehead/forehead-trans": -0.10,
    "eyebrows/eyebrows-trans-forward": 0.30, "eyebrows/eyebrows-trans-down": 0.15, "eyebrows/eyebrows-angle-down": 0.25,
    "eyes/*-eye-eyefold-down": 0.45, "eyes/*-eye-bag": 0.55, "eyes/*-eye-height2": -0.10, "eyes/*-eye-push1-in": 0.10,
    "nose/nose-volume": 0.35, "nose/nose-scale-horiz": 0.35, "nose/nose-point-up": 0.10, "nose/nose-hump": 0.10,
    "cheek/*-cheek-bones": 0.30, "cheek/*-cheek-volume": 0.35,
    "chin/chin-width": 0.35, "chin/chin-bones": 0.20,
    "mouth/mouth-laugh-lines-in": 0.35, "mouth/mouth-scale-horiz": 0.10, "mouth/mouth-lowerlip-volume": 0.10,
    "ears/*-ear-scale": 0.20, "neck/neck-scale-horiz": 0.25,
    "asym/asym-brown-1-l": 0.25, "asym/asym-nose-1-r": 0.20, "asym/asym-jaw-1-l": 0.15,
}


def person():
    return sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)


SKIN = dict(arms=(0.70, 1.02), base="#bd8d74", age=0.95, red=0.62, sun=0.9, freckles=0.40, stubble=0, lips="#a4655a", scar=False, frown=0.6, white="#b4aca0", scalp="#8f867b",
            scalp_hair=(("#6f675e", 24000, 0.75), ("#aba398", 20000, 0.70), ("#d9d3c8", 9000, 0.75)))
EYES = dict(dark="#2c4254", mid="#5a7f98", light="#a8c1cc", amber=0.10)
HAIR = dict(dark="#a0988c", light="#d8d1c5", grey="#f2ede3", greys=0.45, roots=0.16)


def hair(H, P, N, mask, hat=None):
    """Every hair mesh of the Harbormaster."""
    import hair as h
    S = h.Head(P, N, mask)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    return [h.ribbons("brows", *h.brows(S, n=100, length=0.0145), h.BROW, seed=1, twist=0.6),
            h.ribbons("beard", *h.beard(S, eyes, n=370, area=lambda s: step(0.185, 0.150, s.w)), h.DENSE + h.THIN[:3], seed=5, twist=0.35, puff=0.5),
            h.ribbons("sideburns", *h.beard(S, eyes, n=300, cheek=0.026, width=0.0078, thick=0.005, seed=6, area=lambda s: step(0.140, 0.180, s.w) * step(0.36, 0.50, s.u)), h.DENSE + h.THIN[:4], seed=6, twist=0.25, puff=0.3),
            h.ribbons("moustache", *h.moustache(S, n=215, length=0.034, half=0.070, width=0.0074, thick=0.012), h.DENSE + h.THIN, seed=2, twist=0.45),
            h.ribbons("hair", *h.sides(S, eyes, n=170, width=0.0125, length=0.030, gap=0.0050, below=eyes[2] + 0.030, hat=hat), h.DENSE + h.THIN, seed=3, twist=0.07),
            h.ribbons("lashes", *h.lashes(H), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
