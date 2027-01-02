"""Shin 13: thirty-six, trained, broad in the shoulders. Only a strip of skin round his eyes is ever seen."""
from face import LR, moves
from girth import sized

BODY = dict(tall=1.83, gender=1.0, age=0.55, muscle=0.95, weight=0.62, ideal=0.75, height=0.55, race={"caucasian": 1.0})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 42.5, "shoulders": 54.5, "chest": 112, "waist": 87, "hips": 101, "upper arm": 39, "forearm": 32.5, "wrist": 18.4, "palm": 9.1, "hand": 19.6,
        "thigh": 61, "knee": 39.5, "calf": 41, "ankle": 24}
SHAPE = {
    "head/head-rectangular": 0.30, "head/head-fat": -0.25, "forehead/forehead-trans": -0.05,
    "eyebrows/eyebrows-trans-forward": 0.55, "eyebrows/eyebrows-trans-down": 0.45, "eyebrows/eyebrows-angle-down": 0.35, "eyes/*-eye-push1-in": 0.30,
    "nose/nose-hump": 0.25, "nose/nose-scale-vert": 0.10,
    "cheek/*-cheek-bones": 0.45, "cheek/*-cheek-inner": -0.35,
    "chin/chin-width": 0.35, "chin/chin-prominent": 0.30, "chin/chin-bones": 0.35,
    "torso/torso-muscle-pectoral": 0.20, "arms/*-upperarm-shoulder-muscle": 0.25,
    "asym/asym-nose-1-l": 0.10, "asym/asym-jaw-1-r": 0.10,
}


# He never looks friendly: brows pulled down and together, lids narrowed against the sun.
HARD = LR(browDown=0.85, eyeSquint=0.40, noseSneer=0.25)


def person():
    H = sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)
    H.x = H.x + moves(H, HARD)
    return H


SKIN = dict(arms=(-0.45, 1.02), base="#94705a", age=0.85, red=0.20, sun=1.0, freckles=0.15, stubble=0.0, stubble_color="#4a3a30", lips="#a4655a", scar=False, frown=1.0)
EYES = dict(dark="#15191a", mid="#3c4745", light="#7d8c86", amber=0.15)
HAIR = dict(dark="#2c221b", light="#5f4c3a", grey="#9d9183", greys=0.05)
SKIN["scalp"] = None


def hair(H, P, N, mask, hat=None):
    """Brows and lashes: the rest is under the balaclava."""
    import hair as h
    S = h.Head(P, N, mask)
    return [h.ribbons("brows", *h.brows(S, n=110, length=0.0110), h.BROW, seed=1, twist=0.55),
            h.ribbons("lashes", *h.lashes(H), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
