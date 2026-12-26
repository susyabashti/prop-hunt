"""The Detective: a solid, stern man of about forty-eight. Only his eyes and mouth are ever seen."""
from girth import sized

BODY = dict(tall=1.82, gender=1.0, age=0.72, muscle=0.93, weight=0.70, ideal=0.70, height=0.55, race={"caucasian": 1.0})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 44.5, "shoulders": 55.5, "chest": 116, "waist": 95, "hips": 105, "upper arm": 41, "forearm": 34, "wrist": 19.2, "palm": 9.4, "hand": 20,
        "thigh": 66, "knee": 42, "calf": 43.5, "ankle": 25.2}
SHAPE = {
    "head/head-rectangular": 0.35, "head/head-fat": -0.15, "head/head-scale-vert": 0.10,
    "forehead/forehead-trans": -0.10,
    "eyebrows/eyebrows-trans-forward": 0.45, "eyebrows/eyebrows-trans-down": 0.35, "eyebrows/eyebrows-angle-down": 0.35,
    "eyes/*-eye-eyefold-down": 0.05, "eyes/*-eye-bag": 0.40, "eyes/*-eye-push1-in": 0.10,
    "nose/nose-hump": 0.60, "nose/nose-scale-vert": 0.25, "nose/nose-point-down": 0.25, "nose/nose-scale-depth": 0.20,
    "cheek/*-cheek-bones": 0.50, "cheek/*-cheek-inner": -0.40, "cheek/*-cheek-volume": -0.25,
    "chin/chin-width": 0.45, "chin/chin-prominent": 0.40, "chin/chin-bones": 0.45, "chin/chin-cleft": 0.20,
    "mouth/mouth-angles-down": 0.35, "mouth/mouth-scale-horiz": 0.10, "mouth/mouth-lowerlip-volume": 0.10,
    "neck/neck-scale-horiz": 0.10, "torso/torso-muscle-pectoral": 0.20, "arms/*-upperarm-shoulder-muscle": 0.25,
    "asym/asym-brown-1-r": 0.35, "asym/asym-nose-1-l": 0.20, "asym/asym-jaw-1-r": 0.15,
}


STARE = dict(browDownLeft=0.55, browDownRight=0.45, eyeWideLeft=0.40, eyeWideRight=0.40, noseSneerLeft=0.15)  # his face at rest


def person():
    H = sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)
    H.x = H.x + sum(H.moved("faceunits/" + k, w) for k, w in STARE.items())
    return H


SKIN = dict(arms=(-0.45, 1.02), base="#b98c72", age=0.80, red=0.42, sun=0.7, freckles=0.35, stubble=0.55, stubble_color="#4a3a30", lips="#a4655a", scar=False, frown=1.0)
EYES = dict(dark="#39464c", mid="#728a92", light="#b4c4c4", amber=0.20)
HAIR = dict(dark="#33261d", light="#6f5a45", grey="#9d9183", greys=0.18)
SKIN["scalp"] = None


def hair(H, P, N, mask, hat=None):
    """Brows and lashes: the rest is under the balaclava."""
    import hair as h
    from hunters.detective import headgear
    S = h.Head(P, N, mask)
    C, Nm, w = h.brows(S, n=170, length=0.0150)
    ok = headgear.seen(H, C.reshape(-1, 3), 0.002).reshape(len(C), -1).all(1)
    return [h.ribbons("brows", C[ok], Nm[ok], w[ok], h.BROW, seed=1, twist=0.55),
            h.ribbons("lashes", *h.lashes(H), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
