"""Shin 13's clothes: how each piece is cut and how it falls."""
import field
import fingers
import skel
import uniform
import where
from hunters.shin13 import body as body_

ORDER = [[["shirt"], ["boots", "gloves"]], [["trousers"]]]


def stand():
    H = body_.person()
    return H, skel.relaxed(H)


def shirt(H, B, body, bodies):
    """A field shirt of tough cotton, cut wide, with long sleeves that bunch at the elbows and a short collar."""
    return uniform.combat_shirt(H, B, body, bodies, high=0.026, room=0.010, arms=0.017, folds=(0.050, 0.090), lived=0.036, seed=91)


def boots(H, B, body, bodies):
    return field.boots(H, tall=0.215, ease=0.0090)


def waist(B):
    """Where the belt sits."""
    return B["pelvis"][1][2] + 0.042


def trousers(H, B, body, bodies):
    """Wide combat trousers that bunch over the boots."""
    return field.bloused(H, B, body, bodies, where.load("shin13", "boots"), waist(B), seed=97, roomy=1.75, blouse=0.24)


def gloves(H, B, body, bodies):
    """Thin gloves that leave the fingertips bare."""
    return fingers.gloves(H, B, cut=(1.52, 1.62, 1.56, 1.60, 1.62), thick=0.0021, loose=0.0016, start=0.90, full=(1.02, 0.92))
