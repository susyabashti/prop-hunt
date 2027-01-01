"""The Hired Gun's clothes: how each piece is cut and how it falls."""
import fit
import skel
import tailor
import uniform
import where
from hunters.hiredgun import body as body_

ORDER = [[["shirt"], ["boots", "gloves"]], [["trousers"]]]


def stand():
    H = body_.person()
    return H, skel.relaxed(H)


def shirt(H, B, body, bodies):
    """A combat shirt: thin stretch cloth on the body, tough cloth on the arms, a collar with a zip."""
    return uniform.combat_shirt(H, B, body, bodies, high=0.074, neckroom=0.0050)


def boots(H, B, body, bodies):
    return tailor.shoes(H, ease=0.0075, tall=0.200)


def trousers(H, B, body, bodies):
    """Combat trousers with straight legs that fall over the boots."""
    return tailor.trousers(H, B, body, bodies, where.load("hiredgun", "boots"), ease=(0.010, 0.026, 0.016), folds=(0.034, 0.110), low=0.225, drop=-0.030, slant=-0.012, seed=93, leg=(0.063, 0.069, 0.077))


def gloves(H, B, body, bodies):
    return fit.gloves(H, B, thick=0.0026, loose=0.0012, start=0.90, full=(1.02, 0.92))
