"""The Strongman: a man of about thirty-eight who lifts for a living."""
from girth import sized
from muscle import flex
from skinpaint import step

BODY = dict(tall=1.85, gender=1.0, age=0.60, muscle=1.0, weight=0.58, ideal=0.95, height=0.62, race={"caucasian": 0.75, "african": 0.25})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 46, "shoulders": 58, "chest": 124, "waist": 93, "hips": 105, "upper arm": 44, "forearm": 35.5, "wrist": 19.6, "palm": 9.6, "hand": 20,
        "thigh": 66, "knee": 41.5, "calf": 43.5, "ankle": 25.5}
SHAPE = {
    "stomach/stomach-tone": 2.0, "torso/torso-muscle-pectoral": 1.1, "arms/*-upperarm-shoulder-muscle": 1.2, "torso/torso-vshape": 0.3,
    "head/head-square": 0.45, "head/head-fat": 0.05, "head/head-scale-horiz": 0.05,
    "eyebrows/eyebrows-trans-forward": 0.35, "eyebrows/eyebrows-trans-down": 0.30, "eyebrows/eyebrows-angle-down": 0.15,
    "eyes/*-eye-eyefold-down": 0.25, "eyes/*-eye-push1-in": 0.10, "eyes/*-eye-bag": 0.15,
    "nose/nose-scale-horiz": 0.30, "nose/nose-hump": 0.30, "nose/nose-volume": 0.15, "nose/nose-point-down": 0.10,
    "cheek/*-cheek-bones": 0.35, "chin/chin-width": 0.40, "chin/chin-bones": 0.35, "chin/chin-prominent": 0.20,
    "mouth/mouth-lowerlip-volume": 0.15, "ears/*-ear-scale": 0.10,
    "asym/asym-nose-1-r": 0.35, "asym/asym-brown-1-l": 0.20, "asym/asym-jaw-1-l": 0.15,
}


def person():
    return flex(sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE))


HAIRLINE = ((0, 0.066), (22, 0.068), (38, 0.074), (50, 0.066), (62, 0.036), (70, 0.004), (76, -0.034), (86, -0.036), (90, 0.018), (112, 0.016), (117, -0.020), (128, -0.066), (180, -0.080))
SKIN = dict(base="#a87355", like="#c99274", age=0.42, red=0.42, sun=0.9, freckles=0.25, stubble=0.8, stubble_color="#1d1512", lips="#8f5a4c", scar=False, frown=0.8, folds="#7d4433",
            hairline=HAIRLINE, scalp="#4a3529", scalp_hair=(("#1d1512", 26000, 0.80), ("#3a2a22", 9000, 0.60)))
BODY_SKIN = dict(hair=(("#241a15", 9000, 0.75), ("#3a2a22", 4000, 0.55)), veins=1.0, dirt=0.35, sweat=0.45)
BROW = dict(arch=((0.209, 0.022), (0.193, 0.052), (0.187, 0.085), (0.196, 0.112), (0.209, 0.132)), thick=(0.0135, 0.0140, 0.0115, 0.0085, 0.0045))
SKIN["brow"] = ("#241a15", 0.45, BROW["arch"], BROW["thick"])
EYES = dict(dark="#1e120a", mid="#4a2e18", light="#7a5530", amber=0.25, white="#bdb0a3")
HAIR = dict(dark="#17100d", light="#3d2b21", grey="#6d5a4c", greys=0.05, roots=0.10)


def hair(H, P, N, mask, hat=None):
    """Every hair mesh of the Strongman: heavy brows, a full black beard and what shows under the cap."""
    import hair as h
    S = h.Head(P, N, mask)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    return [h.ribbons("brows", *h.brows(S, n=170, length=0.0130, **BROW), h.BROW, seed=1, twist=0.5),
            h.ribbons("beard", *h.beard(S, eyes, n=360, chin=0.052, cheek=0.022, thick=0.011, area=lambda s: step(0.185, 0.150, s.w)), h.DENSE + h.THIN[:3], seed=5, twist=0.35, puff=0.5),
            h.ribbons("sideburns", *h.beard(S, eyes, n=300, chin=0.040, cheek=0.017, width=0.0078, thick=0.005, seed=6, area=lambda s: step(0.140, 0.180, s.w) * step(0.36, 0.50, s.u)), h.DENSE + h.THIN[:4], seed=6, twist=0.25, puff=0.3),
            h.ribbons("moustache", *h.moustache(S, n=230, length=0.027, half=0.068, width=0.0070, thick=0.010), h.DENSE + h.THIN, seed=2, twist=0.45),
            h.ribbons("hair", *h.sides(S, eyes, n=260, line=HAIRLINE, width=0.0120, length=0.034, gap=0.0050, below=eyes[2] + 0.030, hat=hat), h.DENSE + h.THIN, seed=3, twist=0.12),
            h.ribbons("lashes", *h.lashes(H), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
