"""What the Strongman wears, cut on the body and draped."""
import fingers
import gear
import where

ORDER = [[["boots", "gloves", "hat"]], [["trousers"]]]


def waist(B):
    """Where the lifting belt sits."""
    return B["pelvis"][1][2] + 0.095


def boots(H, B, body, bodies):
    return gear.boots(H, tall=0.245, ease=0.0085)


def gloves(H, B, body, bodies):
    return fingers.gloves(H, B, start=0.90)


def hat(H, B, body, bodies):
    return gear.knit_cap(H)


def trousers(H, B, body, bodies):
    return gear.bloused(H, B, body, bodies, where.load("strongman", "boots"), waist(B), seed=61, roomy=1.3)
