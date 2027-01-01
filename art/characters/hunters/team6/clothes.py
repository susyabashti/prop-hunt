"""Team 6's clothes: how each piece is cut and how it falls."""
import field
import fit
import skel
import uniform
import where
from hunters.team6 import body as body_

ORDER = [[["shirt"], ["boots", "gloves"]], [["trousers"]]]


def stand():
    H = body_.person()
    return H, skel.relaxed(H)


def waist(B):
    """Where the belt sits."""
    return B["pelvis"][1][2] + 0.040


def shirt(H, B, body, bodies):
    """A field shirt of the same desert cloth all over, looser than a stretch shirt, with a low collar."""
    return uniform.combat_shirt(H, B, body, bodies, high=0.014, room=0.010, arms=0.018, folds=(0.045, 0.085), lived=0.034, seed=95)


def boots(H, B, body, bodies):
    return field.boots(H, tall=0.225, ease=0.0090)


def trousers(H, B, body, bodies):
    return field.bloused(H, B, body, bodies, where.load("team6", "boots"), waist(B), seed=96, roomy=1.55, blouse=0.20)


def gloves(H, B, body, bodies):
    return fit.gloves(H, B, thick=0.0024, loose=0.0014, start=0.90, full=(1.02, 0.92))
