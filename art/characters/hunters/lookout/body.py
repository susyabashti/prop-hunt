"""The Lookout: a man of about forty-four, wiry once and heavy now."""
from girth import sized
from muscle import flex
from skinpaint import step

BODY = dict(tall=1.82, gender=1.0, age=0.68, muscle=1.0, weight=0.62, ideal=0.85, height=0.58, race={"caucasian": 0.55, "asian": 0.45})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 45, "shoulders": 56.5, "chest": 120, "waist": 94, "hips": 105, "upper arm": 43, "forearm": 35, "wrist": 19.4, "palm": 9.5, "hand": 20,
        "thigh": 65, "knee": 41, "calf": 43, "ankle": 25}
SHAPE = {
    "stomach/stomach-tone": 1.0, "torso/torso-muscle-pectoral": 0.80, "torso/torso-vshape": 0.15, "arms/*-upperarm-shoulder-muscle": 0.90,
    "head/head-rectangular": 0.35, "head/head-fat": -0.20,
    "eyebrows/eyebrows-trans-forward": 0.25, "eyebrows/eyebrows-trans-down": 0.15,
    "eyes/*-eye-eyefold-down": 0.35, "eyes/*-eye-bag": 0.35, "eyes/*-eye-push1-in": 0.05,
    "nose/nose-scale-vert": 0.20, "nose/nose-hump": 0.25, "nose/nose-scale-horiz": 0.05, "nose/nose-point-width": 0.20,
    "cheek/*-cheek-bones": 0.50, "cheek/*-cheek-inner": -0.30, "cheek/*-cheek-volume": -0.25,
    "chin/chin-width": 0.15, "chin/chin-prominent": 0.35, "chin/chin-bones": 0.35,
    "mouth/mouth-laugh-lines-in": 0.30, "mouth/mouth-scale-horiz": 0.10,
    "asym/asym-nose-1-l": 0.30, "asym/asym-brown-1-r": 0.30, "asym/asym-jaw-1-r": 0.20,
}


def person():
    return flex(sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE), 0.8)


HAIRLINE = ((0, 0.074), (20, 0.072), (34, 0.080), (46, 0.072), (58, 0.040), (68, 0.006), (75, -0.028), (86, -0.030), (90, 0.018), (112, 0.016), (117, -0.020), (128, -0.066), (180, -0.082))
SKIN = dict(base="#b27f5c", like="#c99274", age=0.62, red=0.40, sun=1.0, freckles=0.35, stubble=0.9, stubble_color="#231b17", lips="#95604f", scar=False, frown=0.5, folds="#864b38",
            hairline=HAIRLINE, scalp="#4a3a30", scalp_hair=(("#1d1714", 30000, 0.85), ("#4a3e37", 9000, 0.60)))
BODY_SKIN = dict(hair=(("#2a211c", 6000, 0.65), ("#5a4a40", 3000, 0.50)), veins=0.9, dirt=0.30, sweat=0.35)
BROW = dict(arch=((0.206, 0.026), (0.191, 0.054), (0.186, 0.085), (0.195, 0.112), (0.209, 0.132)), thick=(0.0120, 0.0125, 0.0105, 0.0080, 0.0045))
SKIN["brow"] = ("#241c18", 0.40, BROW["arch"], BROW["thick"])
EYES = dict(dark="#1c2019", mid="#56604c", light="#8d9478", amber=0.30, white="#bbb0a4")
HAIR = dict(dark="#1a1512", light="#40342c", grey="#9a8f85", greys=0.16, roots=0.08)
WHORL = (0.012, 0.150, 0.095)  # from between the eyes


def hair(H, P, N, mask, hat=None):
    """Every hair mesh of the Lookout: a tousled head of hair that falls over the band, a moustache and a tuft on the chin."""
    import hair as h
    S = h.Head(P, N, mask)
    import cloth
    import where
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    band = where.load("lookout", "headband")
    return [h.ribbons("brows", *h.brows(S, n=150, length=0.0125, **BROW), h.BROW, seed=1, twist=0.5),
            h.ribbons("beard", *h.beard(S, eyes, n=170, chin=0.019, cheek=0.010, width=0.0080, thick=0.006, area=lambda s: step(0.078, 0.060, s.w)), h.DENSE + h.THIN, seed=5, twist=0.35, puff=0.5),
            h.ribbons("moustache", *h.moustache(S, n=190, length=0.021, half=0.070, width=0.0055, thick=0.006, droop=1.3), h.DENSE + h.THIN, seed=2, twist=0.45),
            h.ribbons("hair", *h.tousled(S, eyes, eyes + WHORL, n=770, line=HAIRLINE, length=0.074, width=0.0180, front=0.85, volume=0.012, band=(band["x"], cloth.normals(band["x"], band["F"]))), h.DENSE[:7] + h.THIN[:1], seed=3, twist=0.22, puff=0.75),
            h.ribbons("lashes", *h.lashes(H), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
