"""Team 6: thirty-one, long-limbed and leaner than the Hired Gun. Only a strip of skin above his glasses is ever seen."""
from girth import sized

BODY = dict(tall=1.85, gender=1.0, age=0.50, muscle=0.88, weight=0.62, ideal=0.75, height=0.55, race={"african": 0.5, "caucasian": 0.5})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 41, "shoulders": 52.5, "chest": 107, "waist": 84, "hips": 99, "upper arm": 37, "forearm": 31.5, "wrist": 18.4, "palm": 9.1, "hand": 19.6,
        "thigh": 59, "knee": 39.5, "calf": 41, "ankle": 24}
SHAPE = {
    "head/head-rectangular": 0.30, "head/head-fat": -0.25, "forehead/forehead-trans": -0.05,
    "eyebrows/eyebrows-trans-forward": 0.35, "eyebrows/eyebrows-trans-down": 0.25, "eyebrows/eyebrows-angle-down": 0.20,
    "nose/nose-hump": 0.25, "nose/nose-scale-vert": 0.10,
    "cheek/*-cheek-bones": 0.45, "cheek/*-cheek-inner": -0.35,
    "chin/chin-width": 0.35, "chin/chin-prominent": 0.30, "chin/chin-bones": 0.35,
    "torso/torso-muscle-pectoral": 0.20, "arms/*-upperarm-shoulder-muscle": 0.25,
    "asym/asym-nose-1-l": 0.10, "asym/asym-jaw-1-r": 0.10,
}


def person():
    return sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)


SKIN = dict(arms=(-0.45, 1.02), base="#8a5f46", age=0.55, red=0.35, sun=0.8, freckles=0.15, stubble=0.0, stubble_color="#4a3a30", lips="#7d4a40", scar=False, frown=0.6)
EYES = dict(dark="#3a3a2c", mid="#6d6a4c", light="#a9a47c", amber=0.25)
HAIR = dict(dark="#2c221b", light="#5f4c3a", grey="#9d9183", greys=0.05)
SKIN["scalp"] = None


def hair(H, P, N, mask, hat=None):
    """Brows and lashes: the rest is under the balaclava."""
    import hair as h
    S = h.Head(P, N, mask)
    return [h.ribbons("brows", *h.brows(S, n=110, length=0.0110), h.BROW, seed=1, twist=0.55),
            h.ribbons("lashes", *h.lashes(H), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
